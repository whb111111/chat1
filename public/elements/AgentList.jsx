import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { useEffect, useState } from "react"
import { Clock, User, Tag, ThumbsUp, Share2, MessageCircle, Heart, ChevronDown, ChevronUp, Twitter, Facebook, Wallet, ChevronLeft, ChevronRight } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog"

export default function AgentList() {
  console.log(props);
  // Pagination related state
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 5; // Display 5 cards per page

  // Ensure props is an array
  const agents = Array.isArray(props?.agents) ? props.agents : [];

  // Calculate pagination data
  const totalPages = Math.ceil(agents.length / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = startIndex + itemsPerPage;
  const currentAgents = agents.slice(startIndex, endIndex);

  // Pagination control function
  const goToPage = (page) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-4">
      {/* List header information */}
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold">Agent List ({agents.length} agents)</h2>
        <div className="text-sm text-gray-500">
          Page {currentPage} of {totalPages}
        </div>
      </div>

      {/* Agent card list */}
      <div className="space-y-3">
        {currentAgents.map((agent, index) => (
          <AgentCard key={agent.Agent_ID || index} props={agent} className={(index % 3) === 0 ? 'AgentCard1' : (index % 3) === 1 ? 'AgentCard2' : 'AgentCard3'} />
        ))}
      </div>

      {/* Pagination controls */}
      {totalPages > 1 && (
        <div className="flex  items-center gap-2 mt-6" style={{justifyContent:'flex-end'}}>
          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage - 1)}
            disabled={currentPage === 1}
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </Button>

          {/* Page number buttons */}
          <div className="flex gap-1">
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((page) => (
              <Button
                key={page}
                variant={currentPage === page ? "default" : "outline"}
                size="sm"
                onClick={() => goToPage(page)}
                className="min-w-[40px]"
              >
                {page}
              </Button>
            ))}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage + 1)}
            disabled={currentPage === totalPages}
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}

      {/* Empty state */}
      {agents.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          <p>No agents found</p>
        </div>
      )}
    </div>
  );
}

// Individual Agent card component
function AgentCard({ props, className }) {
  const Tabs = ["Overview", "Server Config", "Comments"];
  // Tab state management
  const [activeTab, setActiveTab] = useState(0);
  // Dialog state and comment state
  const [showCommentDialog, setShowCommentDialog] = useState(false);
  const [commentText, setCommentText] = useState("");
  // Share dialog state
  const [showShareDialog, setShowShareDialog] = useState(false);
  const [shareText, setShareText] = useState("");
  // Collapse state
  const [isExpanded, setIsExpanded] = useState(false);

  const [likesCount, setLikesCount] = useState(props.likes || 50);
  const [sharesCount, setSharesCount] = useState(props.shares || 23);
  const [commentsCount, setCommentsCount] = useState(props.comments || 12);
  const [heartsCount, setHeartsCount] = useState(props.hearts || 18);

  // Share functionality handler
  const handleShare = (platform) => {
    const shareUrl = window.location.href;
    const text = encodeURIComponent(shareText || "Share this interesting Agent!");

    if (platform === 'twitter') {
      window.open(`https://twitter.com/intent/tweet?text=${text}&url=${shareUrl}`, '_blank');
    } else if (platform === 'facebook') {
      window.open(`https://www.facebook.com/sharer/sharer.php?u=${shareUrl}`, '_blank');
    }

    setSharesCount(prev => prev + 1);
    setShowShareDialog(false);
  };

  const LabelTit = (value) => {
    switch (value) {
      case 'READY':
        return <div className="ReadyLabel LabelTip">{value}</div>
        break;

      default:
        return <div className="PendingLabel LabelTip">{value}</div>
        break;
    }
  }
  //get count
  const getAgentInfo = async (id)=>{
   
    try {
      const res = await fetch(`http://123.125.194.103:18000/api/v1/agents-interact/count/${id}`)
      console.log('====================================');
      console.log(res,'ressss');
      console.log('====================================');
    } catch (error) {
      console.log('====================================');
      console.log(error,'error');
      console.log('====================================');
    }
  }
// toggle-like
const ToggleLike = async (id)=>{
  document.cookie = `access_token=${localStorage.getItem('access_token')};Secure; SameSite=None;Domain=crypato.com`;

  try {
    const res = await fetch(`http://123.125.194.103:18000/api/v1/agents-interact/toggle-like`,{
      method:'POST',
    body: JSON.stringify({
      agent_id: id,
    }),
    })
    console.log('====================================');
    console.log(res,'ressss');
    console.log('====================================');
  } catch (error) {
    console.log('====================================');
    console.log(error,'error');
    console.log('====================================');
  }
}
  useEffect(() => {
    
    getAgentInfo('agent_9c0159df797f4ccf')
  
    return () => {
      
    }
  }, [])
  

  return (
    <Card className="w-full">
      <CardHeader className="AgentCardHeader flex ">
      <div className="AgentCardHeaderleftDom flex items-center ">
          <Avatar className={className}  >
           {props.agent_Name?.charAt(0) || "A"}
          </Avatar>
          <CardTitle className="text-base font-medium">
            {props.agent_Name || 'Unnamed Agent'}
          </CardTitle>
          <>{LabelTit(props.Status)}</>
        </div>
        <div className="AgentCardHeaderrightDom"></div>

      </CardHeader>
      <CardContent className='AgentCardContent flex space-between' >
        <div className="AgentCardContentLeft"></div>
        <div className="AgentCardContentRight">
          <div className='AgentCardContentRight-iconDom'>
            <div className="flex items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => 
                {
                  setLikesCount(prev => prev + 1)
                  ToggleLike('agent_9c0159df797f4ccf')
                }
                
                }>
                <ThumbsUp className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{likesCount}</span>
            </div>
            <div className="flex  items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setHeartsCount(prev => prev + 1)}>
                <Heart className="h-4 w-4 text-red-500" />
              </button>
              <span className="text-xs text-gray-500">{heartsCount}</span>
            </div>
            <div className="flex  items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setShowShareDialog(true)}>
                <Share2 className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{sharesCount}</span>
            </div>
            <div className="flex  items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setActiveTab("comments")}>
                <MessageCircle className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{commentsCount}</span>
            </div>
          </div>
          <button
            className="ml-2 p-1 rounded-full hover:bg-gray-100 focus:outline-none"
            onClick={() => setIsExpanded(prev => !prev)}
            aria-label={isExpanded ? "Collapse content" : "Expand content"}
          >
            {isExpanded ? (
              <ChevronUp className="h-4 w-4 text-gray-500" />
            ) : (
              <ChevronDown className="h-4 w-4 text-gray-500" />
            )}
          </button>
        </div>
      </CardContent>
   
      {isExpanded && (
        <CardContent>
              {/* Tab titles */}

          <div className="isExpandTabsDom">
            {
              Tabs.map((tab, index) => {
                return <div className={`isExpandItems ${index=== activeTab ? 'active' : ''}`} onClick={()=>setActiveTab(index)}>{tab}</div>
              })
            }
          </div>

              {/* Tab content */}
              <div className="pt-4">
                {activeTab === 0 && (
                  <div className="isExpandTab0">
                    <div className="flex item-center" >
                      <div className="isExpandTab0Left">
                        <img src="public/images/agentidIcon.png" alt="" />
                        <span>Agent ID:</span>
                      </div>
                      <span>{props.Agent_ID || ''}</span>
                    </div>
                    <div className="flex item-center" >
                      <div className="isExpandTab0Left">
                        <img src="public/images/walletIcon.png" alt="" />
                        <span>Address:</span>
                      </div>
                      <span>{props.Owner_Address || ''}</span>
                    </div>
                    <div className="flex item-center" >
                      <div className="isExpandTab0Left">
                        <img src="public/images/introIcon.png" alt="" />
                        <span>Introduction:</span>
                      </div>
                      <span>{props.agent_desc || ''}</span>
                    </div>
                  </div>
                )}

                
                {activeTab === 1 && (
                  <div className="space-y-4">
                    <Textarea
                      placeholder="config..."
                      className="w-full text-xs"
                      rows={4}
                      value={JSON.stringify(JSON.parse(props.agent_Config || '{}'), null, 2) || ''}
                      readOnly
                    />
                    <Button size="sm" onClick={() => navigator.clipboard.writeText(JSON.stringify(JSON.parse(props.agent_Config || '{}'), null, 2))}>
                      Copy
                    </Button>
                  </div>
                )}
                {activeTab === 2 && (
                  <div className="space-y-4">
                    <div className="space-y-2">
                      <h4 className="text-sm font-medium">Comments (0)</h4>
                      <div className="text-sm text-muted-foreground">No comments yet</div>
                    </div>
                    <Textarea
                      placeholder="Add a comment..."
                      className="w-full text-xs"
                      rows={2}
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                    />
                    <Button size="sm" onClick={() => setShowCommentDialog(true)}>Submit Comment</Button>

                    {/* Comment dialog */}
                    <Dialog open={showCommentDialog} onOpenChange={setShowCommentDialog}>
                      <DialogContent className="sm:max-w-md">
                        <DialogHeader>
                          <DialogTitle>Confirm to submit comment</DialogTitle>
                        </DialogHeader>
                        <div className="py-4">
                          <p className="text-sm text-muted-foreground mb-2">Are you sure to submit the following comment?</p>
                          <div className="bg-secondary p-3 rounded-md text-sm">
                            {commentText || "No comment content"}
                          </div>
                        </div>
                        <DialogFooter className="sm:justify-between">
                          <DialogClose asChild>
                            <Button type="button" variant="secondary">
                              Cancel
                            </Button>
                          </DialogClose>
                          <Button
                            type="button"
                            onClick={() => {
                              // Add submit comment logic here
                              alert("Comment submitted: " + commentText);
                              setCommentText("");
                              setShowCommentDialog(false);
                            }}
                          >
                            Confirm
                          </Button>
                        </DialogFooter>
                      </DialogContent>
                    </Dialog>
                  </div>
                )}
              </div>
        </CardContent>
      )}

      {/* Share dialog */}
      <Dialog open={showShareDialog} onOpenChange={setShowShareDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Share to Social Media</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <Textarea
              value={shareText}
              onChange={(e) => setShareText(e.target.value)}
              className="mb-4 text-xs"
              placeholder="Write something..."
            />
            <div className="flex justify-center gap-4">
              <Button onClick={() => handleShare('twitter')} className="flex items-center gap-2 bg-[#1DA1F2] hover:bg-[#1a94e0]">
                <Twitter className="h-4 w-4" />
                Twitter
              </Button>
              <Button onClick={() => handleShare('facebook')} className="flex items-center gap-2 bg-[#4267B2] hover:bg-[#3b5998]">
                <Facebook className="h-4 w-4" />
                Facebook
              </Button>
            </div>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="secondary">
                Cancel
              </Button>
            </DialogClose>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

// Tab button component
function TabButton({ isActive, onClick, children }) {
  return (
    <button
      className={`px-4 py-2 ${isActive ? "border-b-2 border-primary font-medium" : "text-muted-foreground"}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}